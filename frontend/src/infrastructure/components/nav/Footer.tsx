import { Flex } from 'antd'
import { Footer } from 'antd/es/layout/layout'
import { Link } from 'react-router'

const NavFooter = () => {
    return (
        <Footer>
            <Flex justify="space-between" align="center">
                <span>&copy; {new Date().getFullYear()} UNED</span>
                <Link to="/acerca-de">Acerca de y cómo citar</Link>
            </Flex>
        </Footer>
    )
}
export default NavFooter
